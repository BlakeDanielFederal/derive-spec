package com.acme.shop.service.impl;

import com.acme.shop.constants.Limits;
import com.acme.shop.constants.Status;
import com.acme.shop.domain.DecisionAction;
import com.acme.shop.domain.Invoice;
import com.acme.shop.domain.Order;
import com.acme.shop.event.OrderPlacedEvent;
import com.acme.shop.repository.DecisionActionRepository;
import com.acme.shop.repository.InvoiceRepository;
import com.acme.shop.repository.OrderRepository;
import com.acme.shop.service.OrderService;
import com.acme.shop.service.PaymentGateway;
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Date;
import java.util.List;
import java.util.stream.Collectors;
import javax.persistence.EntityManager;
import javax.persistence.PersistenceContext;
import javax.persistence.StoredProcedureQuery;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * Order intake, cancellation, expiry and invoicing, all in one service (as in the legacy app).
 */
@Service("orderService")
public class OrderServiceImpl implements OrderService {

    private static final BigDecimal UNIT_PRICE = new BigDecimal("12.50");
    private static final BigDecimal TAX_RATE = new BigDecimal("0.20");

    @Autowired
    private OrderRepository orderRepository;

    @Autowired
    private InvoiceRepository invoiceRepository;

    @Autowired
    private DecisionActionRepository decisionActionRepository;

    @Autowired
    private PaymentGateway paymentGateway;

    @Autowired
    private ApplicationEventPublisher eventPublisher;

    @PersistenceContext
    private EntityManager entityManager;

    @Value("${shop.discount.threshold}")
    private BigDecimal discountThreshold;

    @Override
    @Transactional
    public Order placeOrder(String customerId, int qty) {
        if (qty <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        if (qty > Limits.MAX_QTY) {
            throw new IllegalArgumentException("too many");
        }
        BigDecimal total = UNIT_PRICE.multiply(BigDecimal.valueOf(qty));
        if (total.compareTo(discountThreshold) > 0) {
            total = total.multiply(new BigDecimal("0.90")).setScale(2, RoundingMode.HALF_UP);
        }
        Order order = new Order();
        order.setCustomerId(customerId);
        order.setQuantity(qty);
        order.setTotal(total);
        order.setStatus(Status.PLACED);
        order.setCreatedAt(new Date());
        order.setPaymentReference(paymentGateway.charge(customerId, total));
        Order saved = orderRepository.save(order);
        eventPublisher.publishEvent(new OrderPlacedEvent(this, saved.getId()));
        return saved;
    }

    @Override
    @Transactional
    public Order cancelOrder(Long orderId) {
        Order order = orderRepository.findOne(orderId);
        if (Status.SHIPPED.equals(order.getStatus())) {
            throw new IllegalStateException("cannot cancel a shipped order");
        }
        DecisionAction action = decisionActionRepository.findByDecisionAndFromStatus("CANCEL", order.getStatus());
        order.setStatus(action.getToStatus());
        paymentGateway.refund(order.getPaymentReference());
        return orderRepository.save(order);
    }

    @Override
    @Transactional
    public int expireStaleOrders() {
        StoredProcedureQuery query = entityManager.createNamedStoredProcedureQuery("closeStaleOrders");
        query.execute();
        List<Order> expired = orderRepository.findByStatus(Status.EXPIRED).stream()
                .filter(o -> o.getPaymentReference() != null)
                .collect(Collectors.toList());
        expired.forEach(o -> paymentGateway.refund(o.getPaymentReference()));
        return expired.size();
    }

    @Override
    @Transactional
    public Invoice issueInvoice(Long orderId) {
        Order order = orderRepository.findOne(orderId);
        Invoice invoice = new Invoice();
        invoice.setOrderId(order.getId());
        invoice.setNumber("INV-" + order.getId());
        invoice.setNet(order.getTotal());
        invoice.setTax(order.getTotal().multiply(TAX_RATE).setScale(2, RoundingMode.HALF_UP));
        return invoiceRepository.save(invoice);
    }
}
