package io.conduit.tag;

import io.conduit.support.PostgresIntegrationTest;
import io.conduit.support.SqlStates;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.dao.DataIntegrityViolationException;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.catchThrowable;

/** RULE-020: unique index on tags.name (db/schema.rb:59). */
class TagNameUniqueIndexTest extends PostgresIntegrationTest {

    @Autowired
    TagRepository tags;

    @Test
    void duplicateTagNameIsRejectedByUniqueIndex() {
        tags.saveAndFlush(new Tag("dragons"));
        Throwable thrown = catchThrowable(() -> tags.saveAndFlush(new Tag("dragons")));
        assertThat(thrown).isInstanceOf(DataIntegrityViolationException.class);
        assertThat(SqlStates.of(thrown)).isEqualTo(SqlStates.UNIQUE_VIOLATION);
        assertThat(SqlStates.message(thrown)).contains("index_tags_on_name");
    }

    @Test
    void nullTagNamesAreAllowed() {
        tags.saveAndFlush(new Tag(null));
        tags.saveAndFlush(new Tag(null));
        assertThat(count("tags")).isEqualTo(2);
    }
}
