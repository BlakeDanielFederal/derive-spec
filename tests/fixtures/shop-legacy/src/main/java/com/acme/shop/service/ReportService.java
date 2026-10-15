package com.acme.shop.service;

import java.math.BigDecimal;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

/** Phase 7 case: a consumer that picks a PaymentGateway implementation by @Qualifier, not XML/field name. */
@Service
public class ReportService {

    @Autowired
    @Qualifier("bankGateway")
    private PaymentGateway gateway;

    public String statementCharge(String customerId, BigDecimal total) {
        return gateway.charge(customerId, total);
    }
}
