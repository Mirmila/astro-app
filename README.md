# Astro Maps Starter (Next.js + FastAPI + Supabase)

MVP completo para criar mapas astrais com **Next.js (App Router + TS + Tailwind)** no frontend,
**FastAPI + Swiss Ephemeris** no backend e **Supabase** para auth/DB.

## 0) Pré-requisitos
- Docker e Docker Compose instalados
- Um projeto Supabase (nuvem) com **URL** e **anon key**

## 1) Configurar variáveis
Crie `.env` a partir de `.env.example` e preencha:
```env
NEXT_PUBLIC_SUPABASE_URL=...
NEXT_PUBLIC_SUPABASE_ANON_KEY=...
NEXT_PUBLIC_BACKEND_URL=http://localhost:8000
ALLOWED_ORIGINS=http://localhost:3000
EPHE_PATH=/app/ephe
```

## 2) Criar tabelas e RLS no Supabase
Abra o SQL Editor do Supabase e rode os arquivos em `supabase/` na ordem:
1. `001_schema.sql`
2. `002_policies.sql`

## 3) Subir tudo
```bash
docker compose up --build
```
- Frontend: http://localhost:3000
- Backend (docs): http://localhost:8000/docs

> O backend baixa automaticamente os arquivos de efemérides no primeiro start (pasta `backend/app/ephe`).

## 4) Fluxo
1. Acesse o app → preencha o formulário (dados de nascimento).
2. Clique em **Calcular mapa** → o frontend chama o backend `/charts`.
3. O **SVG** do mapa é renderizado em tempo real.
4. (Opcional) Autentique-se com Supabase e persista resultados nas tabelas.

## 5) Estrutura
```
astro-maps-starter/
  backend/        # FastAPI + Swiss Ephemeris
  frontend/       # Next.js + Tailwind + supabase-js
  supabase/       # SQL de schema e RLS
```

## 6) Próximos passos
- Salvar charts e positions via Supabase.
- Exportar PNG/PDF do SVG.
- Suporte a trânsitos e sinastria.
- Cache Redis (hash de parâmetros).
```

