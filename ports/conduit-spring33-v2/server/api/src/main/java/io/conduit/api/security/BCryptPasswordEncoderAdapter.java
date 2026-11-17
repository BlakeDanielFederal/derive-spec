package io.conduit.api.security;

import io.conduit.api.config.ConduitProperties;
import io.conduit.core.service.PasswordEncoder;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.stereotype.Component;

/** Backs the core {@link PasswordEncoder} with Spring Security's BCrypt. */
@Component
public class BCryptPasswordEncoderAdapter implements PasswordEncoder {

  private final BCryptPasswordEncoder bcrypt;

  public BCryptPasswordEncoderAdapter(ConduitProperties properties) {
    this.bcrypt = new BCryptPasswordEncoder(properties.passwordCost());
  }

  @Override
  public String encode(String rawPassword) {
    return bcrypt.encode(rawPassword);
  }

  @Override
  public boolean matches(String rawPassword, String digest) {
    return digest != null && bcrypt.matches(rawPassword, digest);
  }
}
