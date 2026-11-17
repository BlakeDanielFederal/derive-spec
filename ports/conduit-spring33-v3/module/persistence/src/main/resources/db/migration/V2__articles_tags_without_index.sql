-- derive-tags RULE-046: legacy declares the articles_tags index on two quoted string literals
-- (":article_id," and ":tag_id"), so it indexes nothing about article or tag, and duplicate
-- article/tag pairs are not prevented. V1 kept a working (article_id, tag_id) index; the spec
-- says the association has no effective index or constraint on article or tag, and the change's
-- tasks forbid a corrective index while the preserve-or-correct question (design.md, Open
-- Questions) is unanswered. So the index goes, and nothing guards the pair: consumers must not
-- assume an article/tag pair is unique (a tag given twice on create is stored twice).
DROP INDEX index_articles_tags_on_article_id_and_tag_id;
