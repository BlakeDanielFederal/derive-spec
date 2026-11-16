package io.conduit.tag;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;

import java.util.List;
import java.util.Optional;

public interface TagRepository extends JpaRepository<Tag, Long> {

    Optional<Tag> findByName(String name);

    /** Legacy {@code Tag.pluck(:name)}: every name, in byte order (SQLite answers from index_tags_on_name). */
    @Query(value = "SELECT name FROM tags ORDER BY name COLLATE \"C\" NULLS FIRST", nativeQuery = true)
    List<String> allNames();
}
