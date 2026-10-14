package com.acme.shop.service.impl;

import com.acme.shop.service.PaymentGateway;
import java.math.BigDecimal;
import java.util.UUID;

/** Wired in root-context.xml as bean "paymentGateway". */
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
