package com.acme.shop.service.impl;

import com.acme.shop.service.PaymentGateway;
import java.math.BigDecimal;
import java.util.UUID;
import org.springframework.context.annotation.Primary;

/** Wired in root-context.xml as bean "paymentGateway". */
@Primary
public class CardGateway implements PaymentGateway {

    @Override
    public String charge(String customerId, BigDecimal amount) {
        return "card-" + UUID.randomUUID();
    }

    @Override
    public void refund(String paymentReference) {
        // provider refund API call
    }
}
