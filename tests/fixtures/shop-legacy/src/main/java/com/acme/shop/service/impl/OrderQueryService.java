package com.acme.shop.service.impl;

import com.acme.shop.constants.Status;
import com.acme.shop.domain.Order;
import com.acme.shop.domain.QOrder;
import com.mysema.query.jpa.impl.JPAQuery;
import java.util.List;
import javax.persistence.EntityManager;
import javax.persistence.PersistenceContext;
import org.springframework.stereotype.Service;

/** Phase 7 case: a QueryDSL (mysema 3.x, ncr-dev's version) sink reading ORDERS. */
@Service
public class OrderQueryService {

    @PersistenceContext
    private EntityManager em;

    public List<Order> shippedOrders() {
        JPAQuery query = new JPAQuery(em);
        QOrder order = QOrder.order;
        return query.from(order).where(order.status.eq(Status.SHIPPED)).list(order);
    }
}
