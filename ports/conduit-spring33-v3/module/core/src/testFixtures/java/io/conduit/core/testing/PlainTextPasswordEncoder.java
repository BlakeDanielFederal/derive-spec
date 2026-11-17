package io.conduit.core.testing;

import io.conduit.core.service.PasswordEncoder;

/** A reversible stand-in for the BCrypt encoder: "digest:" + password. Unit tests only. */
public class PlainTextPasswordEncoder implements PasswordEncoder {

  @Override
  public String encode(CharSequence rawPassword) {
    return "digest:" + rawPassword;
  }

  @Override
  public boolean matches(CharSequence rawPassword, String digest) {
    return digest != null && digest.equals(encode(rawPassword));
  }
}
