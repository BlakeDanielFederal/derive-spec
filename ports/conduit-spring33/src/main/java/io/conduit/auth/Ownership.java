package io.conduit.auth;

import io.conduit.common.OwnedRecord;
import io.conduit.user.User;

import java.util.Objects;

/**
 * Legacy {@code ApplicationController#owner?(model)}: {@code model.user_id == @current_user.id}
 * (RULE-049). The one ownership check every author-only action uses (design decision 2).
 */
public final class Ownership {

    private Ownership() {
    }

    /** True only when the record's user reference equals the current user's id. */
    public static boolean owner(OwnedRecord record, User currentUser) {
        return record.getUserId() != null && Objects.equals(record.getUserId(), currentUser.getId());
    }
}
