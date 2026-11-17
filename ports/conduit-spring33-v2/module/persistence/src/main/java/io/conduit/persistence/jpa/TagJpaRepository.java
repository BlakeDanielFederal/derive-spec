package io.conduit.persistence.jpa;

import io.conduit.core.model.Tag;
import java.util.List;
import java.util.Optional;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;

/** Spring Data repository for {@link Tag}. */
public interface TagJpaRepository extends JpaRepository<Tag, Long> {

  @Query("select t.name from Tag t order by t.id")
  List<String> findAllNames();

  Optional<Tag> findByName(String name);
}
