package com.acme.shop.service;

import java.math.BigDecimal;

public interface PaymentGateway {

    String charge(String customerId, BigDecimal amount);

    void refund(String paymentReference);
}
