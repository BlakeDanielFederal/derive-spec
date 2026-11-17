package io.conduit.core.service;

import java.util.List;

/** A new article as submitted: its fields and the names of its tags. */
public record ArticleDraft(String title, String description, String body, List<String> tagList) {}
