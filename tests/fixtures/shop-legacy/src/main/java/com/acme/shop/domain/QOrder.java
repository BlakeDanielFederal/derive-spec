package com.acme.shop.domain;

import static com.mysema.query.types.PathMetadataFactory.forVariable;

import com.mysema.query.types.path.EntityPathBase;
import com.mysema.query.types.path.StringPath;

/**
 * Hand-written minimal QueryDSL path for Order (the APT plugin normally generates Q* classes; kept manual
 * so the fixture compiles offline). Stands in for ncr-dev's generated Q* classes.
 */
public class QOrder extends EntityPathBase<Order> {

    private static final long serialVersionUID = 1L;

    public static final QOrder order = new QOrder("order");

    public final StringPath status = createString("status");

    public QOrder(String variable) {
        super(Order.class, forVariable(variable));
    }
}
