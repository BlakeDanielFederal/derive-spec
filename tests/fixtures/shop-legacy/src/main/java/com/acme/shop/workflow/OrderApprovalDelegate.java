package com.acme.shop.workflow;

import org.activiti.engine.delegate.DelegateExecution;
import org.activiti.engine.delegate.JavaDelegate;
import org.springframework.stereotype.Component;

/** Phase 7 case: an Activiti JavaDelegate invoked from order-approval.bpmn20.xml, both by class and by name. */
@Component("orderApprovalDelegate")
public class OrderApprovalDelegate implements JavaDelegate {

    @Override
    public void execute(DelegateExecution execution) {
        execution.setVariable("approved", Boolean.TRUE);
    }
}
