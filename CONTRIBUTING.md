# Como contribuir

Escolha uma issue e combine o escopo com a direção antes de iniciar. Faça um pull request por mudança e indique quais áreas serão editadas. Duas pessoas podem trabalhar em paralelo quando as mudanças têm pontos de integração definidos.

| Referência | Uso |
|---|---|
| `main` | Base aprovada. A promoção depende de revisão e aprovação do criador. |
| `develop` | Integração do trabalho experimental. Use como base dos pull requests normais. |
| `feature/*` | Trabalho novo, por exemplo `feature/col-03-prop-industrial`. |
| `fix/*` | Correções, por exemplo `fix/col-02-reproducao`. |
| Tags `v*` | Referências das versões distribuídas. |

Solicite revisão de outro desenvolvedor antes de integrar. Abra um rascunho se ainda estiver validando a mudança. Prefira commits pequenos no imperativo, como `Corrige sobreposição do indicador na pausa`. Inclua saída de testes, limitações e imagens em mudanças visuais. Consulte [AGENTS.md](AGENTS.md) para a direção técnica.

Para compilar no Windows, use Rust estável, Cargo, as ferramentas C++ do Visual Studio e o Windows SDK. A partir da raiz:

```powershell
.\scripts\dev.ps1 -Action Run -Jobs 1
cargo fmt --all -- --check
cargo clippy --workspace --all-targets --locked -- -D warnings
cargo test --workspace --locked
```

Use o smoke apropriado ao sistema alterado e faça um teste nativo quando a mudança afetar renderização, áudio ou entrada. O [guia dos testers](docs/public/TESTERS.md) descreve a informação esperada. O binário Windows e o ZIP ficam nas releases oficiais após autorização.

Mantenha documentos de direção, spoilers, credenciais, caches e artefatos de teste fora do Git público. Use o mecanismo de compartilhamento da equipe para evidências restritas.
