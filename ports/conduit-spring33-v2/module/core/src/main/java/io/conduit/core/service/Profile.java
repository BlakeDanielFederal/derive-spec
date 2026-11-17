package io.conduit.core.service;

import io.conduit.core.model.User;

/** A user's public profile as seen by a viewer: the user and whether the viewer follows them. */
public record Profile(User user, boolean following) {}
