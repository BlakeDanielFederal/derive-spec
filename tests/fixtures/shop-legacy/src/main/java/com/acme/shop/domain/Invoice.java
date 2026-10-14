package com.acme.shop.domain;

import java.math.BigDecimal;
import javax.persistence.Column;
import javax.persistence.Entity;
import javax.persistence.GeneratedValue;
import javax.persistence.Id;
import javax.persistence.Table;

@Entity
@Table(name = "INVOICE")
public class Invoice {

    @Id
    @GeneratedValue
    @Column(name = "INVOICE_ID")
    private Long id;

    @Column(name = "INVOICE_NO")
    private String number;

    @Column(name = "ORDER_ID")
    private Long orderId;

    @Column(name = "NET")
    private BigDecimal net;

    @Column(name = "TAX")
    private BigDecimal tax;

    public Long getId() { return id; }
    public String getNumber() { return number; }
    public void setNumber(String number) { this.number = number; }
    public Long getOrderId() { return orderId; }
    public void setOrderId(Long orderId) { this.orderId = orderId; }
    public BigDecimal getNet() { return net; }
    public void setNet(BigDecimal net) { this.net = net; }
    public BigDecimal getTax() { return tax; }
    public void setTax(BigDecimal tax) { this.tax = tax; }
}
