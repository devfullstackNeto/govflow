# Adapter administrativo — Fase 1

Esta fase é estritamente read-only. `ContainerDetector` usa apenas `docker ps` e
`docker inspect`; não usa `docker exec`, Rails Runner, SQL ou escrita. O diretório,
Rails e Bundle são inferências da imagem/labels e deverão ser verificados por execução
interna somente em fase posterior.
