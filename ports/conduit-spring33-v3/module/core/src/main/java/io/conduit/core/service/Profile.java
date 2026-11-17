package io.conduit.core.service;

import io.conduit.core.model.User;

/** A user's public profile and whether the viewer follows them (RULE-037). */
public record Profile(User user, boolean following) {}
