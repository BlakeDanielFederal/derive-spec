package io.conduit.persistence;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import io.conduit.core.model.Tag;
import io.conduit.persistence.jpa.TagJpaRepository;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.jdbc.core.JdbcTemplate;

/** RULE-017: the unique index on tags.name rejects a duplicate tag. */
@PersistenceTest
class UniqueTagTest {

  @Autowired JdbcTemplate jdbc;
  @Autowired TagJpaRepository tags;

  @Test
  void duplicateTagNameIsRejected() {
    Rows.tag(jdbc, "dragons");

    assertThatThrownBy(() -> Rows.tag(jdbc, "dragons"))
        .isInstanceOf(DataIntegrityViolationException.class)
        .hasMessageContaining("index_tags_on_name");
  }

  @Test
  void duplicateTagThroughJpaIsRejected() {
    tags.saveAndFlush(new Tag("unicorns"));

    assertThatThrownBy(() -> tags.saveAndFlush(new Tag("unicorns")))
        .isInstanceOf(DataIntegrityViolationException.class);
  }

  @Test
  void distinctNamesAreAccepted() {
    Rows.tag(jdbc, "alpha");
    Rows.tag(jdbc, "Alpha");
    assertThat(
            jdbc.queryForObject(
                "SELECT count(*) FROM tags WHERE lower(name) = 'alpha'", Long.class))
        .isEqualTo(2);
  }
}
