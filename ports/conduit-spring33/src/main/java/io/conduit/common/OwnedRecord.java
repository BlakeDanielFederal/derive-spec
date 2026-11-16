package io.conduit.common;

/** A record that belongs to a user through a {@code user_id} column (legacy {@code belongs_to :user}). */
public interface OwnedRecord {

    /** The record's {@code user_id}, without loading the user. */
    Long getUserId();
}
