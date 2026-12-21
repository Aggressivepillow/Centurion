# Windows release order

Each main push builds the browser package so that even a following documentation merge has a matching build. Reruns replace the browser artifact. Release packaging checks the exact source workflow, repository and main branch. Only publishing is serialized with GitHub's extended queue. The publisher reads main again immediately before creating a release and skips superseded commits. A failed current build leaves the prior release available. Manual testing of earlier builds cannot advance latest.
