package io.conduit.persistence.adapter;

import io.conduit.core.repository.TagRepository;
import io.conduit.persistence.jpa.TagJpaRepository;
import java.util.List;
import org.springframework.stereotype.Repository;

/** Implements the core {@link TagRepository} port with Spring Data JPA. */
@Repository
public class TagRepositoryAdapter implements TagRepository {

  private final TagJpaRepository jpa;

  public TagRepositoryAdapter(TagJpaRepository jpa) {
    this.jpa = jpa;
  }

  @Override
  public List<String> findAllNames() {
    return jpa.findAllNames();
  }
}
