# NEXUS branch plan

All NEXUS branches are cut from `nexus/00-foundation`, which itself is created from the existing `main` commit. Feature branches are siblings and should open pull requests back into the foundation branch. Do not rewrite `main`.

| Branch | Responsibility |
|---|---|
| `nexus/00-foundation` | Product contract, architecture and shared configuration |
| `nexus/01-teacher-network` | Provider adapters, teacher registry, scoring and provenance |
| `nexus/02-full-parameter-training` | Non-quantized full-parameter training for the 4B student |
| `nexus/03-continuous-controller` | 60-minute time-boxed train/evaluate/promote/rollback loop |
| `nexus/04-evaluation-gates` | Hold-out evaluation, domain metrics and regression policy |
| `nexus/05-venice-chat-ui` | Venice-inspired chat surface and separate Intelligence Lab |
| `nexus/06-api-integration` | NEXUS API routes and application integration |
| `nexus/07-ci-release` | CI coverage, deployment wiring and release documentation |

## Integration policy

1. Feature branches are based on the same foundation commit.
2. Each feature branch owns distinct paths where possible.
3. Each feature branch opens a pull request targeting `nexus/00-foundation`.
4. Merge only after CI and the full diff have been checked.
5. Promote the integrated foundation to `main` only after a complete deployment smoke test.

The branch graph is intentional: the foundation is the common parent; feature branches do not silently inherit each other's unfinished work.
