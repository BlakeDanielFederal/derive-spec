package io.conduit.core.service;

/** One-way password hashing; the server module backs it with BCrypt. */
public interface PasswordEncoder {

  String encode(String rawPassword);

  boolean matches(String rawPassword, String digest);
}
