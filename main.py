from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, field_validator
from typing import Dict
import re
from datetime import date

app = FastAPI(
    title="API de Previdência",
    description="Gerenciamento de participantes e planos de previdência",
    version="1.0.0",
    openapi_tags=[
        {"name": "Participantes", "description": "Operações com participantes"},
        {"name": "Planos", "description": "Operações com planos de previdência"},
    ]
)

# FORÇA OPENAPI 3.0
original_openapi = app.openapi

def custom_openapi():
    if app.openapi_schema:
        return app.openapi_schema

    openapi_schema = original_openapi()
    openapi_schema["openapi"] = "3.0.3"

    app.openapi_schema = openapi_schema
    return app.openapi_schema

app.openapi = custom_openapi

# "Banco" em memória
participantes: Dict[int, dict] = {}
planos: Dict[int, dict] = {}

participante_id_seq = 1
plano_id_seq = 1


# ----------------------
# MODELS
# ----------------------
class Participante(BaseModel):
    nome: str
    cpf: str
    data_nascimento: date

    #  Nome
    @field_validator("nome")
    @classmethod
    def validar_nome(cls, v):
        if not v or not v.strip():
            raise ValueError("Nome não pode ser vazio")
        if not re.match(r"^[A-Za-zÀ-ÿ\s]+$", v):
            raise ValueError("Nome deve conter apenas letras e espaços")
        return v

    # CPF
    @field_validator("cpf")
    @classmethod
    def validar_cpf(cls, v):
        # remove máscara
        cpf = re.sub(r"\D", "", v)

        if len(cpf) != 11:
            raise ValueError("CPF deve ter 11 dígitos")

        if cpf == cpf[0] * 11:
            raise ValueError("CPF inválido")

        # validação real de CPF
        def calc_digito(cpf, peso):
            soma = sum(int(cpf[i]) * (peso - i) for i in range(len(cpf)))
            resto = soma % 11
            return "0" if resto < 2 else str(11 - resto)

        digito1 = calc_digito(cpf[:9], 10)
        digito2 = calc_digito(cpf[:10], 11)

        if cpf[-2:] != digito1 + digito2:
            raise ValueError("CPF inválido")

        return cpf  # retorna sem máscara

    # Data de nascimento
    @field_validator("data_nascimento")
    @classmethod
    def validar_data(cls, v):
        hoje = date.today()

        if v > hoje:
            raise ValueError("Data de nascimento não pode ser no futuro")

        idade = hoje.year - v.year - ((hoje.month, hoje.day) < (v.month, v.day))

        if idade < 18:
            raise ValueError("Participante deve ser maior de 18 anos")

        return v


class PlanoPrevidencia(BaseModel):
    participante_id: int
    saldo: float
    tipo_plano: str  # Ex: "BD", "CD"

    @field_validator("saldo")
    @classmethod
    def validar_saldo(cls, v):
        if v < 0:
            raise ValueError("Saldo não pode ser negativo")
        return v

    @field_validator("tipo_plano")
    @classmethod
    def validar_tipo(cls, v):
        if v not in ["BD", "CV"]:
            raise ValueError("Tipo de plano deve ser 'BD' ou 'CV' ")
        return v


# ----------------------
# PARTICIPANTES CRUD
# ----------------------
@app.post("/participantes", tags=["Participantes"])
def criar_participante(participante: Participante):
    global participante_id_seq

    # 🔒 valida CPF único
    for p in participantes.values():
        if p["cpf"] == participante.cpf:
            raise HTTPException(400, "CPF já cadastrado")

    participantes[participante_id_seq] = {
        "id": participante_id_seq,
        "nome": participante.nome,
        "cpf": participante.cpf,
        "data_nascimento": participante.data_nascimento
    }

    participante_id_seq += 1
    return participantes[participante_id_seq - 1]


@app.get("/participantes", tags=["Participantes"])
def listar_participantes():
    return list(participantes.values())


@app.get("/participantes/{participante_id}", tags=["Participantes"])
def buscar_participante(participante_id: int):
    if participante_id not in participantes:
        raise HTTPException(404, "Participante não encontrado")
    return participantes[participante_id]


@app.put("/participantes/{participante_id}", tags=["Participantes"])
def atualizar_participante(participante_id: int, participante: Participante):
    if participante_id not in participantes:
        raise HTTPException(404, "Participante não encontrado")

    # 🔒 valida CPF único (exceto ele mesmo)
    for pid, p in participantes.items():
        if p["cpf"] == participante.cpf and pid != participante_id:
            raise HTTPException(400, "CPF já cadastrado")

    participantes[participante_id]["nome"] = participante.nome
    participantes[participante_id]["cpf"] = participante.cpf
    participantes[participante_id]["data_nascimento"] = participante.data_nascimento

    return participantes[participante_id]


@app.delete("/participantes/{participante_id}", tags=["Participantes"])
def deletar_participante(participante_id: int):
    if participante_id not in participantes:
        raise HTTPException(404, "Participante não encontrado")

    # valida se possui plano
    for plano in planos.values():
        if plano["participante_id"] == participante_id:
            raise HTTPException(400, "Participante possui plano associado")

    del participantes[participante_id]
    return {"message": "Participante deletado com sucesso"}


# ----------------------
# PLANOS CRUD
# ----------------------
@app.post("/planos", tags=["Planos"])
def criar_plano(plano: PlanoPrevidencia):
    global plano_id_seq

    if plano.participante_id not in participantes:
        raise HTTPException(400, "Participante não existe")

    planos[plano_id_seq] = {
        "id": plano_id_seq,
        "participante_id": plano.participante_id,
        "saldo": plano.saldo,
        "tipo_plano": plano.tipo_plano
    }

    plano_id_seq += 1
    return planos[plano_id_seq - 1]


@app.get("/planos", tags=["Planos"])
def listar_planos():
    return list(planos.values())


@app.get("/planos/{plano_id}", tags=["Planos"])
def buscar_plano(plano_id: int):
    if plano_id not in planos:
        raise HTTPException(404, "Plano não encontrado")
    return planos[plano_id]


@app.put("/planos/{plano_id}", tags=["Planos"])
def atualizar_plano(plano_id: int, plano: PlanoPrevidencia):
    if plano_id not in planos:
        raise HTTPException(404, "Plano não encontrado")

    if plano.participante_id not in participantes:
        raise HTTPException(400, "Participante não existe")

    planos[plano_id]["participante_id"] = plano.participante_id
    planos[plano_id]["saldo"] = plano.saldo
    planos[plano_id]["tipo_plano"] = plano.tipo_plano

    return planos[plano_id]


@app.delete("/planos/{plano_id}", tags=["Planos"])
def deletar_plano(plano_id: int):
    if plano_id not in planos:
        raise HTTPException(404, "Plano não encontrado")

    del planos[plano_id]
    return {"message": "Plano deletado com sucesso"}