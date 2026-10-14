package com.acme.shop.domain;

import javax.persistence.Column;
import javax.persistence.Entity;
import javax.persistence.Id;
import javax.persistence.Table;

/** Lookup row: which status an order moves to when a decision is taken in a given status. */
@Entity
@Table(name = "DECISION_ACTION")
public class DecisionAction {

    @Id
    @Column(name = "DECISION_ACTION_ID")
    private Long id;

    @Column(name = "DECISION")
    private String decision;

    @Column(name = "FROM_STATUS")
    private String fromStatus;

    @Column(name = "TO_STATUS")
    private String toStatus;

    public String getDecision() { return decision; }
    public String getFromStatus() { return fromStatus; }
    public String getToStatus() { return toStatus; }
}
