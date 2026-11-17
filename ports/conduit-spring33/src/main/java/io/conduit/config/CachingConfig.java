package io.conduit.config;

import org.springframework.cache.annotation.EnableCaching;
import org.springframework.context.annotation.Configuration;

/**
 * Rails.cache: the cache store is chosen per environment through {@code spring.cache.type} -
 * {@code none} (:null_store) in test (RULE-062) and in development without the caching marker,
 * {@code simple} (:memory_store) in development with it (RULE-074).
 */
@Configuration
@EnableCaching
public class CachingConfig {
}
