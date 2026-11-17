package io.conduit.api.request;

/**
 * The user fields a client may send. Other fields in the {@code user} object are ignored. The
 * presence and uniqueness rules live in the domain service, which reports them as one 422 map.
 */
public record UserParams(
    String username, String email, String password, String image, String bio) {}
