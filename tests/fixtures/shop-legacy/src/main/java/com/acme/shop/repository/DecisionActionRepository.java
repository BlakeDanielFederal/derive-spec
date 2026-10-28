package com.acme.shop.repository;

import com.acme.shop.domain.DecisionAction;
import org.springframework.data.jpa.repository.JpaRepository;

public interface DecisionActionRepository extends JpaRepository<DecisionAction, Long> {

    DecisionAction findByDecisionAndFromStatus(String decision, String fromStatus);
}
