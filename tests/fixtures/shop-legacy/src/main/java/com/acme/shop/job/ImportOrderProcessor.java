package com.acme.shop.job;

import com.acme.shop.domain.Order;
import com.acme.shop.service.OrderService;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.stereotype.Component;

/** Chunk processor for importOrdersJob: each line is "customerId;quantity". */
@Component("importOrderProcessor")
public class ImportOrderProcessor implements ItemProcessor<String, Order> {

    @Autowired
    private OrderService orderService;

    @Override
    public Order process(String line) {
        String[] parts = line.split(";");
        return orderService.placeOrder(parts[0], Integer.parseInt(parts[1]));
    }
}
