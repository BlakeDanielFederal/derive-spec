package io.conduit.api.security;

import io.conduit.core.service.PasswordEncoder;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.stereotype.Component;

/** The core {@link PasswordEncoder} implemented with Spring Security's BCrypt (RULE-029). */
@Component
public class BCryptPasswordEncoderAdapter implements PasswordEncoder {

  private final BCryptPasswordEncoder bcrypt = new BCryptPasswordEncoder();

  @Override
  public String encode(CharSequence rawPassword) {
    return bcrypt.encode(rawPassword);
  }

  @Override
  public boolean matches(CharSequence rawPassword, String digest) {
    return rawPassword != null && digest != null && bcrypt.matches(rawPassword, digest);
  }
}
