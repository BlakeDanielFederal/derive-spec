package io.conduit.api;

import static org.assertj.core.api.Assertions.assertThat;

import io.conduit.api.support.Http;
import io.conduit.api.support.Http.Reply;
import java.util.UUID;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;

/** Profiles over HTTP against PostgreSQL (RULE-025, RULE-032, RULE-033, RULE-035, RULE-059). */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@ActiveProfiles("test")
class ProfilesEndToEndTest {

  @LocalServerPort int port;
  @Autowired JdbcTemplate jdbc;
  Http http;

  @BeforeEach
  void setUp() {
    http = new Http(port);
  }

  @Test
  void showFollowTwiceAndUnfollow() throws Exception {
    String suffix = UUID.randomUUID().toString().substring(0, 8);
    String a = "pa_" + suffix;
    String b = "pb_" + suffix;
    String token = http.registerAndLogin(a);
    http.registerAndLogin(b);

    Reply show = http.call("GET", "/api/profiles/" + b, null, null);
    assertThat(show.status()).isEqualTo(200);
    assertThat(show.body().get("profile").get("username").asText()).isEqualTo(b);
    assertThat(show.body().get("profile").get("following").asBoolean()).isFalse();

    Reply follow = http.call("POST", "/api/profiles/" + b + "/follow", "Token " + token, null);
    Reply again = http.call("POST", "/api/profiles/" + b + "/follow", "Token " + token, null);
    assertThat(follow.status()).isEqualTo(200);
    assertThat(again.body().get("profile").get("following").asBoolean()).isTrue();
    assertThat(followRows(a, b)).isEqualTo(1L);

    Reply showAsFollower = http.call("GET", "/api/profiles/" + b, "Token " + token, null);
    assertThat(showAsFollower.body().get("profile").get("following").asBoolean()).isFalse();

    Reply unfollow = http.call("DELETE", "/api/profiles/" + b + "/follow", "Token " + token, null);
    assertThat(unfollow.status()).isEqualTo(200);
    assertThat(unfollow.body().get("profile").get("following").asBoolean()).isFalse();
    assertThat(followRows(a, b)).isZero();

    assertThat(http.call("GET", "/api/profiles/nobody_" + suffix, null, null).status())
        .isEqualTo(500);
  }

  private Long followRows(String follower, String following) {
    return jdbc.queryForObject(
        "SELECT count(*) FROM followers f JOIN users a ON a.id = f.follower_id"
            + " JOIN users b ON b.id = f.following_id WHERE a.username = ? AND b.username = ?",
        Long.class,
        follower,
        following);
  }
}
