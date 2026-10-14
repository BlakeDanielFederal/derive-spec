package com.acme.shop.service.impl;

import com.acme.shop.service.PaymentGateway;
import java.math.BigDecimal;

/** Wired in root-context.xml as bean "bankGateway"; not used by order intake. */
public class BankGateway implements PaymentGateway {

    @Override
    public String charge(String customerId, BigDecimal amount) {
        if (amount.compareTo(new BigDecimal("5000")) > 0) {
            throw new IllegalArgumentException("bank transfer limit exceeded");
        }
        return "bank-" + customerId;
    }

    @Override
    public void refund(String paymentReference) {
        throw new UnsupportedOperationException("refunds are handled manually");
    }
}
