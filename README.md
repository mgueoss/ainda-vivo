![AINDA VIVO, terror psicológico em primeira pessoa](docs/public/imagens/banner.jpg)

Uma vistoria de rotina leva você à Estação de Bombeamento 07. Entre corredores de concreto, máquinas em funcionamento e registros de turno incompletos, o ambiente pede atenção até quando nada parece acontecer.

**AINDA VIVO** é um protótipo solo de terror psicológico para PC, feito em Rust e Bevy. A exploração combina áudio direcional, uma lanterna de alcance limitado e estética de câmera corporal, com efeitos ajustáveis.

## Baixar e jogar

| Versão | Download |
|---|---|
| **v0.0.12-dev.10 — Movimento**, recomendada para testes | [ZIP Windows x64](https://github.com/mgueoss/ainda-vivo/releases/download/v0.0.12-dev.10/ainda-vivo-v0.0.12-dev.10-windows-x64.zip) · [Notas e SHA-256](https://github.com/mgueoss/ainda-vivo/releases/tag/v0.0.12-dev.10) |
| **v0.0.11 — Colapso**, base aprovada | [ZIP Windows x64](https://github.com/mgueoss/ainda-vivo/releases/download/v0.0.11/ainda-vivo-v0.0.11-windows-x64.zip) · [Notas e SHA-256](https://github.com/mgueoss/ainda-vivo/releases/tag/v0.0.11) |

1. Baixe o ZIP na versão escolhida e extraia todos os arquivos para uma pasta.
2. Abra **AINDA-VIVO.exe** e clique em **JOGAR**. Se o inicializador pedir o Visual C++ x64, autorize a instalação oficial da Microsoft.
3. No menu do jogo, escolha **Iniciar expedição**.

Com o driver e o runtime instalados, o jogo funciona offline. Em caso de erro, abra **DIAGNÓSTICO** no inicializador. [Todas as versões](https://github.com/mgueoss/ainda-vivo/releases) · [Guia dos testers](docs/public/TESTERS.md)

## Capturas do jogo

| Menu | Estação 07 |
|---|---|
| ![Tela inicial do jogo, introduzida em Ecos do Desaparecimento](docs/public/imagens/menu.jpg) | ![Lanterna iluminando o painel da Bomba 02 em Movimento](docs/public/imagens/bomba-02.jpg) |

![Corredor da estação na versão inicial do protótipo](docs/public/imagens/corredor.jpg)

## Controles

| Tecla | Ação |
|---|---|
| WASD / mouse | Mover / olhar |
| Shift | Correr |
| Ctrl esquerdo ou C | Agachar enquanto pressiona |
| Espaço | Pular |
| E / F | Interagir / ligar ou desligar a lanterna |
| R | Usar a reserva de foco, se disponível |
| Esc / Enter | Pausar ou voltar / confirmar |
| F3 / F4 | Alternar diagnóstico / modo VHS |

O jogo inclui pânico e alterações sensoriais. Em **Configurações → Acessibilidade**, você pode reduzir o movimento da câmera e a intensidade audiovisual e exibir indicadores opcionais.

## Requisitos

- Windows 10 ou 11 x64, com driver gráfico compatível com Direct3D 12 ou Vulkan 1.1.
- Visual C++ Redistributable x64, verificado pelo inicializador.
- PC de referência com Ryzen 5 5600G, GTX 1660 Super e 16 GB de RAM. A configuração orienta os testes. Os requisitos mínimos ainda serão medidos.

A distribuição portátil já inclui o jogo e seus recursos. Ferramentas de desenvolvimento são usadas apenas para compilar o código.

## Desenvolvimento

`main` mantém a base aprovada. `develop` reúne os experimentos integrados. Veja [como contribuir](CONTRIBUTING.md), [as mudanças por versão](CHANGELOG.md) e [o roadmap público](docs/public/ROADMAP.md).

Direção criativa e projeto por [mgueoss](https://github.com/mgueoss). Motor gráfico [Bevy](https://bevy.org/), com Rust e bibliotecas de código aberto. As licenças das dependências acompanham cada pacote em `LICENCAS.txt`.
