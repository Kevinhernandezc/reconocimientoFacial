# ER - FaceVideoDB

```mermaid
erDiagram
    PEOPLE ||--o{ REFERENCE_IMAGES : "tiene"
    PEOPLE ||--o{ MATCHES : "aparece en"
    REFERENCE_IMAGES ||--o{ MATCHES : "se usa para comparar"
    ANALYSES ||--o{ MATCHES : "genera"

    PEOPLE {
        int id PK
        nvarchar user_key
        nvarchar name
        datetime2 created_at
    }

    REFERENCE_IMAGES {
        int id PK
        int person_id FK
        nvarchar original_filename
        nvarchar stored_path
        nvarchar embedding
        datetime2 created_at
    }

    ANALYSES {
        int id PK
        nvarchar user_key
        nvarchar source_name
        int frames_checked
        int matches_found
        datetime2 created_at
    }

    MATCHES {
        int id PK
        int analysis_id FK
        int person_id FK
        int reference_image_id FK
        nvarchar frame_name
        int frame_index
        float distance
        float threshold
        datetime2 created_at
    }
```

## Relaciones

- `people 1 - N reference_images`: una persona puede tener muchas fotos de referencia.
- `people 1 - N matches`: una persona puede aparecer en muchas coincidencias.
- `reference_images 1 - N matches`: una foto de referencia puede participar en muchas coincidencias.
- `analyses 1 - N matches`: un analisis puede generar muchas coincidencias.
