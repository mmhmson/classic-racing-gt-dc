/* som.h — áudio sintetizado do protótipo de fórmula. */
#ifndef SOM_H
#define SOM_H

void som_iniciar(void);
void som_atualizar(void);                                   /* 1x por quadro */
void som_motor(float rpm, float acelerador, float derrapagem, float na_grama);  /* tudo 0..1 */
void som_rival(float rpm, float volume, float pan, float doppler); /* rival mais próximo; pan 0 = esq., 1 = dir.; doppler = fator de tom */
void som_torcida(float volume);
void som_torcida_vibra(float forca);                        /* rugido da torcida (0..1): largada, ultrapassagem... */                             /* 0..1 */
void som_bip(int largada);                                  /* 0: bip das luzes, 1: largada */
void som_batida(float volume);                              /* contato/muro */

void som_chuva(float chuva, float agua_pneu);                /* 0..1 cada */
void som_trovao(void);
void som_musica(int faixa);
void som_jogo_mudo(int m);
void som_musica_modo(int m);                               /* corrida: 0 aleatória, 1..3 faixa fixa */
void som_ui(int tipo);                                      /* 1 mover, 2 mudar, 3 confirmar, 4 voltar */
void som_volume_jogo(float v);                              /* carros e ambiente, 0..1 */                                  /* 1 = só a música (menu) */                                 /* -1 = silêncio, 0 = menu, 1/2 = corrida */
void som_musica_volume(float v);
void som_musica_estado(int *faixa, unsigned *lidas, unsigned *tocadas);                            /* 0..1 */

#endif
