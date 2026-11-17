package io.conduit.persistence;

import static org.assertj.core.api.Assertions.assertThat;

import io.conduit.core.model.BaseEntity;
import io.conduit.core.model.Tag;
import jakarta.persistence.MappedSuperclass;
import org.junit.jupiter.api.Test;

/** RULE-044: every model shares one abstract base with id and UTC audit timestamps. */
class BaseEntityTest extends JpaTestBase {

  @Test
  void modelExtendsTheBase_auditFieldsArePopulatedAndTheBaseHasNoTable() {
    Tag tag = em.persistFlushFind(new Tag("rule-044"));

    assertThat(tag).isInstanceOf(BaseEntity.class);
    assertThat(tag.getId()).isNotNull();
    assertThat(tag.getCreatedAt()).isNotNull();
    assertThat(tag.getUpdatedAt()).isEqualTo(tag.getCreatedAt());
    assertThat(BaseEntity.class.isAnnotationPresent(MappedSuperclass.class)).isTrue();
    assertThat(
            jdbc.queryForObject(
                "select count(*) from information_schema.tables where table_schema ="
                    + " current_schema() and table_name in ('base_entity', 'application_record')",
                Integer.class))
        .isZero();
  }

  @Test
  void auditTimestampsAreStoredInUtc() {
    Tag tag = em.persistFlushFind(new Tag("rule-044-utc"));

    java.time.Instant stored =
        jdbc.queryForObject(
                "select created_at at time zone 'UTC' from tags where id = ?",
                java.sql.Timestamp.class,
                tag.getId())
            .toInstant();
    assertThat(java.time.Duration.between(tag.getCreatedAt(), stored).abs())
        .isLessThan(java.time.Duration.ofHours(1));
  }
}
