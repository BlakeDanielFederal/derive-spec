package io.conduit.api.security;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;

/** RULE-029: the BCrypt adapter behind the core PasswordEncoder. */
class BCryptPasswordEncoderAdapterTest {

  private final BCryptPasswordEncoderAdapter encoder = new BCryptPasswordEncoderAdapter();

  @Test
  void encodesToABcryptDigestThatMatchesOnlyThePassword() {
    String digest = encoder.encode("s3cret");

    assertThat(digest).startsWith("$2").isNotEqualTo("s3cret").doesNotContain("s3cret");
    assertThat(encoder.matches("s3cret", digest)).isTrue();
    assertThat(encoder.matches("wrong", digest)).isFalse();
    assertThat(encoder.matches("s3cret", null)).isFalse();
  }
}
