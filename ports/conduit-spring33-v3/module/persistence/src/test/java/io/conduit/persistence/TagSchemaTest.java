package io.conduit.persistence;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import io.conduit.core.model.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.dao.DataIntegrityViolationException;

/** RULE-012: tag names are unique at the data store; a tag may have no name. */
class TagSchemaTest extends JpaTestBase {

  @Test
  void duplicateTagName_isRejectedByTheDataStore() {
    em.persistAndFlush(new Tag("r012"));

    assertThatThrownBy(
            () ->
                jdbc.update(
                    "insert into tags (name, created_at, updated_at) values ('r012', now(), now())"))
        .isInstanceOf(DataIntegrityViolationException.class);
  }

  @Test
  void tagsWithoutANameAreAccepted() {
    em.persistAndFlush(new Tag(null));
    em.persistAndFlush(new Tag(null));

    assertThat(jdbc.queryForObject("select count(*) from tags where name is null", Integer.class))
        .isEqualTo(2);
    assertThat(indexes("tags").get("index_tags_on_name")).startsWith("CREATE UNIQUE INDEX");
  }
}
