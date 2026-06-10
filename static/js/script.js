document.addEventListener("DOMContentLoaded", function() {
    console.log("Alexandria System carregado com sucesso!");

    // Exemplo: Validação ou aviso visual ao enviar formulários
    const formCliente = document.getElementById("formCliente");
    if (formCliente) {
        formCliente.addEventListener("submit", function(event) {
            const nome = document.getElementById("nome").value;
            alert(`Enviando dados do cliente: ${nome}`);
        })
    }
});