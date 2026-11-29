INSERT INTO land_cover_classes (id, code, name)
VALUES (7, 'flooded_vegetation', 'Flooded vegetation')
ON CONFLICT (id) DO NOTHING;