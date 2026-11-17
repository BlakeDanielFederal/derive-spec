package io.conduit.core.service;

import java.util.List;

/** A new article: title, description, body and the tag names to attach (null when absent). */
public record ArticleDraft(String title, String description, String body, List<String> tagList) {}
