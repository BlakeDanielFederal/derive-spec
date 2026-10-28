package com.acme.shop.listener;

import com.acme.shop.event.OrderPlacedEvent;
import com.acme.shop.service.OrderService;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationListener;
import org.springframework.stereotype.Component;

@Component
public class BillingListener implements ApplicationListener<OrderPlacedEvent> {

    @Autowired
    private OrderService orderService;

    @Override
    public void onApplicationEvent(OrderPlacedEvent event) {
        orderService.issueInvoice(event.getOrderId());
    }
}
