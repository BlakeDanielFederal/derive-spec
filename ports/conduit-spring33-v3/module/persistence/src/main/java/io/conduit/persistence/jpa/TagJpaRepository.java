package io.conduit.persistence.jpa;

import io.conduit.core.model.Tag;
import java.util.List;
import java.util.Optional;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;

public interface TagJpaRepository extends JpaRepository<Tag, Long> {

  Optional<Tag> findByName(String name);

  /**
   * Name order: legacy reads the names without an ORDER BY and its store answers from the unique
   * name index, so clients see them sorted by name (byte order; this database's collation is C).
   */
  @Query("select t.name from Tag t order by t.name asc nulls first")
  List<String> findAllNames();
}
