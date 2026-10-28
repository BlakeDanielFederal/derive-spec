package com.acme.shop.service;

import com.acme.shop.domain.Invoice;
import com.acme.shop.domain.Order;

public interface OrderService {

    Order placeOrder(String customerId, int qty);

    Order cancelOrder(Long orderId);

    int expireStaleOrders();

    Invoice issueInvoice(Long orderId);
}
