package io.conduit.core.service;

/** Turns a password into the stored digest and checks a password against it (RULE-029). */
public interface PasswordEncoder {

  String encode(CharSequence rawPassword);

  boolean matches(CharSequence rawPassword, String digest);
}
