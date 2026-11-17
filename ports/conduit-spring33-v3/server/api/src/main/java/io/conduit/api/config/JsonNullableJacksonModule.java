package io.conduit.api.config;

import org.openapitools.jackson.nullable.JsonNullableModule;
import org.springframework.stereotype.Component;

/**
 * Registers {@code JsonNullable} with Spring's ObjectMapper, so a request DTO can tell a field that
 * was left out from one sent as {@code null} (the profile update applies only the fields given).
 */
@Component
public class JsonNullableJacksonModule extends JsonNullableModule {

  private static final long serialVersionUID = 1L;
}
