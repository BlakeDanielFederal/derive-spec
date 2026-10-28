package com.acme.shop.service;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.stereotype.Service;

/**
 * Phase 7 case: an unqualified PaymentGateway injection whose field name matches no bean id — the @Primary
 * implementation wins, and the @Profile'd implementation (BankGateway) is conditional.
 */
@Service
public class RefundService {

    @Autowired
    private PaymentGateway gateway;

    public void refundOrder(String reference) {
        gateway.refund(reference);
    }
}
