package io.conduit.persistence;

import static org.assertj.core.api.Assertions.assertThat;

import io.conduit.core.repository.TagRepository;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;

/** The tag list is sorted by name (as legacy serves it), not by creation. */
class TagNamesTest extends JpaTestBase {

  @Autowired TagRepository tags;

  @Test
  void namesAreSortedByName() {
    jdbc.update("delete from articles_tags");
    jdbc.update("delete from tags");
    for (String name : new String[] {"tn-shared", "tn-new", "Tn-upper"}) {
      jdbc.update("insert into tags (name, created_at, updated_at) values (?, now(), now())", name);
    }

    assertThat(tags.findAllNames()).containsExactly("Tn-upper", "tn-new", "tn-shared");
  }
}
