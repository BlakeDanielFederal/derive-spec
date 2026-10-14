package com.acme.shop.scheduler;

import com.acme.shop.service.OrderService;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class StaleOrderScheduler {

    @Autowired
    private OrderService orderService;

    @Scheduled(cron = "0 0 2 * * *")
    public void expireStaleOrders() {
        orderService.expireStaleOrders();
    }
}
