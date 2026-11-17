package io.conduit.core.service;

/**
 * Changes to the current user's account. A null field is left unchanged, except {@code password}:
 * every update must carry the password, which is re-digested (legacy contract, RULE-026).
 */
public record UserUpdate(
    String username, String email, String password, String image, String bio) {}
