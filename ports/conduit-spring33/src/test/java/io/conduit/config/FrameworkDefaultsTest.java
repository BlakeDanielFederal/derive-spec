package io.conduit.config;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Nested;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.core.env.Environment;
import org.springframework.test.context.ActiveProfiles;

import static org.assertj.core.api.Assertions.assertThat;

/**
 * RULE-072: baseline framework defaults apply unless a profile overrides them (design D8: the
 * Spring Boot 3.3 defaults stand in for load_defaults 7.0; the Rails UTC time-zone default is kept).
 */
class FrameworkDefaultsTest {

    @Nested
    @SpringBootTest
    @ActiveProfiles("test")
    class BootWithoutOverrides {

        @Autowired
        Environment env;

        @Autowired
        ObjectMapper objectMapper;

        @Test
        void defaultsApply() {
            // Rails 7.0 defaults: config.time_zone = "UTC", active_record.default_timezone = :utc
            assertThat(env.getProperty("spring.jackson.time-zone")).isEqualTo("UTC");
            assertThat(env.getProperty("spring.jpa.properties.hibernate.jdbc.time_zone")).isEqualTo("UTC");
            assertThat(objectMapper.getSerializationConfig().getTimeZone().getID()).isEqualTo("UTC");
            // Spring Boot default left in place: nulls are serialized (as Rails as_json does).
            assertThat(env.getProperty("spring.jackson.default-property-inclusion")).isNull();
        }
    }

    @Nested
    @SpringBootTest
    @ActiveProfiles({"test", "override-probe"})
    class BootWithAnOverride {

        @Autowired
        ObjectMapper objectMapper;

        @Test
        void overriddenValueApplies() {
            assertThat(objectMapper.getSerializationConfig().getTimeZone().getID()).isEqualTo("America/Chicago");
        }
    }
}
