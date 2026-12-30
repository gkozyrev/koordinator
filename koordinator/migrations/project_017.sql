-- Explicit Cyrillic folding also works on databases initialized with LC_CTYPE=C.
CREATE FUNCTION search_fold(text) RETURNS text LANGUAGE sql IMMUTABLE STRICT PARALLEL SAFE
RETURN lower(translate($1, 'АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯё',
                               'абвгдеежзийклмнопрстуфхцчшщъыьэюяе'));
CREATE FUNCTION search_terms(text) RETURNS tsvector LANGUAGE sql IMMUTABLE STRICT PARALLEL SAFE
RETURN to_tsvector('russian', search_fold($1)) || to_tsvector('english', search_fold($1));
CREATE INDEX drive_search_content ON drive_index USING gin(search_terms(body));
CREATE INDEX memory_search_content ON memory_fragment USING gin(search_terms(body));
CREATE INDEX document_search_content ON document USING gin(search_terms(body));
