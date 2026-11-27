from typing import Literal

from pydantic import BaseModel, Field

Eixo = Literal["Atenção à Saúde", "Gestão em Saúde", "Educação em Saúde", "Não identificado"]
Status = Literal["Alinhada", "Parcialmente alinhada", "Não alinhada"]
Nivel = Literal["Lembrar", "Compreender", "Aplicar", "Analisar", "Avaliar", "Criar"]


class QuestaoAnalisada(BaseModel):
    numero: str = Field(description="Número ou identificador da questão no documento, ex.: '1', '2a'.")
    resumo: str = Field(description="Resumo de uma frase do que a questão cobra.")
    eixo: Eixo = Field(description="Eixo da DCN a que a questão mais se relaciona.")
    competencias: list[str] = Field(description="Competências/temas da DCN que a questão mobiliza.")
    nivel_cognitivo: Nivel = Field(description="Nível predominante na taxonomia de Bloom.")
    status: Status = Field(description="Grau de alinhamento da questão com a DCN.")
    justificativa: str = Field(description="Por que recebeu esse status, citando a DCN fornecida.")
    sugestao: str = Field(description="Como ajustar a questão para alinhá-la melhor à DCN. Vazio se já alinhada.")


class RelatorioDCN(BaseModel):
    resumo_geral: str = Field(description="Parecer geral de 3 a 5 frases sobre o alinhamento do documento.")
    pontuacao: int = Field(description="Nota de 0 a 100 de alinhamento geral com a DCN.")
    eixos_cobertos: list[str] = Field(description="Eixos da DCN contemplados pelo documento.")
    eixos_lacunas: list[str] = Field(description="Eixos/temas da DCN que o documento NÃO contempla.")
    recomendacoes: list[str] = Field(description="Recomendações gerais priorizadas.")
    questoes: list[QuestaoAnalisada]


class RelatorioResposta(BaseModel):
    arquivo: str
    dcn_fontes: list[str]
    modelo: str
    caracteres_analisados: int
    truncado: bool
    relatorio: RelatorioDCN
