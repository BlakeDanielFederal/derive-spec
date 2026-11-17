package io.conduit.api.request;

/** POST /api/auth/login: top-level credentials, as legacy clients send them. */
public record LoginRequest(String email, String password) {}
