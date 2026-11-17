package io.conduit.api.request;

import jakarta.validation.constraints.NotNull;

/** PUT /api/user: {@code {"user": {...}}}; a missing envelope is a bad request (400). */
public record UpdateUserRequest(@NotNull UserParams user) {}
