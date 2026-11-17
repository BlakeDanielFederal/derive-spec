package io.conduit.api.request;

import jakarta.validation.constraints.NotNull;

/** POST /api/users: {@code {"user": {...}}}; a missing envelope is a bad request (400). */
public record RegisterUserRequest(@NotNull UserParams user) {}
