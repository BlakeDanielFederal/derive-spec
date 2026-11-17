package io.conduit.core.service;

/** An article update; a null field is left unchanged. Tags are not updatable (RULE-017). */
public record ArticleChanges(String title, String description, String body) {}
