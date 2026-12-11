# MCP local da SERVE

O servidor `serve-local` foi registrado na configuração pessoal do Codex desta máquina como processo STDIO. Usa o Python da `.venv` do projeto e `apps.robot.mcp_server`; as chamadas continuam passando pela API HTTPS autenticada e pelas permissões administrativas da SERVE.

A configuração contém `SERVE_API_URL`, `PYTHONPATH` e `SERVE_API_AUTH_FILE`. Este último aponta para um arquivo privado com `access` e `refresh`, fora do versionamento. O cliente renova o access token quando recebe 401 e persiste o recibo atualizado atomicamente. Não copie JWTs para o TOML, argumentos de comandos ou mensagens. Se o refresh expirar ou for revogado, é necessário novo login administrativo pelo fluxo existente.

A autenticação por arquivo só existe no modo local STDIO. O serviço HTTP mantém JWT por requisição e nunca usa o arquivo local ou tokens de ambiente como substituto do usuário remoto. As chamadas locais são serializadas durante a leitura/renovação do recibo para evitar disputa entre ferramentas no mesmo processo.

Para inspecionar a configuração sem revelar segredos:

```powershell
codex mcp get serve-local
```

Para registrar em outra instalação, ajuste os caminhos e aponte para o recibo privado já obtido por login autorizado:

```powershell
codex mcp add serve-local --env SERVE_API_URL=https://servenegociosimobiliarios.com.br --env SERVE_API_AUTH_FILE=C:/caminho/privado/api-auth.json --env PYTHONPATH=C:/projeto/serve/back-end -- C:/projeto/serve/.venv/Scripts/python.exe -m apps.robot.mcp_server
```

Depois de salvar a configuração, reinicie o servidor nas configurações de MCP do aplicativo para carregá-lo na interface. A configuração e o comportamento de reinício seguem a [documentação oficial do MCP no Codex](https://learn.chatgpt.com/docs/extend/mcp?surface=cli). A conexão desta máquina foi testada pelo SDK oficial por STDIO: inicialização, 61 ferramentas e consultas reais autenticadas ao catálogo.

A captura do Drive desta rodada usa os conectores disponíveis e o leitor somente de leitura já configurado no projeto. Originais, hashes, páginas, folhas de contato, planos e comprovantes permanecem no diretório privado ignorado pelo Git `back-end/reports/mcp-local/`. Os documentos enviados à SERVE ficam no estágio privado; não há conexão direta ao banco de produção.
