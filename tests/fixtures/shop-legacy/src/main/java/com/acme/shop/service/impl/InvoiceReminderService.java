package com.acme.shop.service.impl;

import com.acme.shop.constants.Status;
import com.acme.shop.domain.Order;
import com.acme.shop.repository.OrderRepository;
import java.util.List;
import org.springframework.beans.factory.annotation.Autowired;

/** Scheduled from root-context.xml via task:scheduled; not component-scanned. */
public class InvoiceReminderService {

    @Autowired
    private OrderRepository orderRepository;

    public int sendReminders() {
        List<Order> placed = orderRepository.findByStatus(Status.PLACED);
        int sent = 0;
        for (Order order : placed) {
            if (order.getPaymentReference() == null) {
                sent++;
            }
        }
        return sent;
    }
}
