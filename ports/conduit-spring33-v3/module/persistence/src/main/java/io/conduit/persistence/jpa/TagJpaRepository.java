package io.conduit.persistence.jpa;

import io.conduit.core.model.Tag;
import java.util.Optional;
import org.springframework.data.jpa.repository.JpaRepository;

public interface TagJpaRepository extends JpaRepository<Tag, Long> {

  Optional<Tag> findByName(String name);
}
