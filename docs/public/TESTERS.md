# Guia dos testers

A versão recomendada é [v0.0.12-dev.10 — Movimento](https://github.com/mgueoss/ainda-vivo/releases/tag/v0.0.12-dev.10). Para comparar um comportamento com a base aprovada, use [v0.0.11 — Colapso](https://github.com/mgueoss/ainda-vivo/releases/tag/v0.0.11).

1. Baixe o ZIP Windows x64 e extraia todo o conteúdo.
2. Abra **AINDA-VIVO.exe**. Autorize o Visual C++ x64 oficial apenas se solicitado.
3. Clique em **JOGAR** e faça uma primeira vistoria. Em Configurações, ajuste câmera, áudio e VHS ao seu conforto.

O SHA-256 está nas notas e no arquivo `.zip.sha256`. No PowerShell, `Get-FileHash -Algorithm SHA256 -LiteralPath '.\ainda-vivo-v0.0.12-dev.10-windows-x64.zip'` mostra o valor para comparação.

Ao [relatar um problema](https://github.com/mgueoss/ainda-vivo/issues/new/choose), informe a versão, edição do Windows, GPU, passos para reproduzir, frequência, resultado observado e esperado. Para falhas na abertura, clique em **DIAGNÓSTICO**. Os arquivos `inicio.log` e `jogo.log` ficam em `%LOCALAPPDATA%\AindaVivo\launcher\VERSÃO`. Revise nomes de usuário, caminhos pessoais e spoilers antes de anexar arquivos.

Se puder repetir com efeitos de câmera reduzidos, som mais baixo ou uma rota diferente, informe se o problema persistiu. Para percepção de medo, conforto ou orientação, descreva o momento e o que você percebeu, sem precisar adivinhar a causa técnica.
