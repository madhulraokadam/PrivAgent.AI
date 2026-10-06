# PrivAgentAI

**One intelligent assistant. Synthetic Indian bank examples. Policy-aware controls.**

PrivAgentAI is an academic prototype for exploring bank-aware policy assistance and simulated transfer security. It uses demo contexts named **State Bank of India · Demo**, **Canara Bank · Demo**, and **Indian Bank · Demo**. Those names identify examples only: the policies, limits, customer data, and transfers are synthetic and are not issued or endorsed by the named banks. No real money moves.

## Features

- React and Vite dashboard with a welcome page, account overview, policy assistant, transfer simulation, transactions, security center, bank comparison, analytics, and a floating chat assistant.
- FastAPI API with bearer-token authentication, customer-scoped account and transaction access, audit events, and policy/risk endpoints.
- Original synthetic demo policies with transfer thresholds, daily limits, and an illustrative transfer workflow.
- Optional bank-filtered ChromaDB retrieval and local Ollama models. Deterministic policy responses work without the optional RAG setup.
- Optional AWS Rekognition Face Liveness step-up plus comparison to a consented, locally encrypted enrolled selfie. Both checks must pass before a high-risk simulated transfer; setup is required and failures fail closed.

## Run locally (Windows)

Requirements: Python 3.11+ and Node.js 20+.

In a PowerShell window, from this project folder:

```powershell
cd backend
py -3.11 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
# Change JWT_SECRET in .env to a unique random value.
uvicorn app.main:app --reload --port 8002
```

In a second PowerShell window:

```powershell
cd frontend
pnpm install
pnpm dev
```

Open <http://localhost:5173>. The API docs are at <http://localhost:8002/docs>.

Demo credentials: `CUST001`, `CUST002`, or `CUST003` with password `demo123`. Use only these synthetic accounts; never enter real bank credentials.

## Optional local RAG and LLM

Install Ollama and pull the models:

```powershell
ollama pull llama3.2:3b
ollama pull embeddinggemma
```

With the backend virtual environment active, run `python -m rag.ingest` from `backend` to embed the synthetic policy documents. Without Ollama/Chroma, the API uses its deterministic policy text.

## Optional AWS face liveness and enrolled-face matching

This integration is disabled until AWS resources and local configuration are supplied. The frontend uses AWS Amplify's Face Liveness UI component, Cognito guest credentials, and Rekognition streaming; the backend creates one-use sessions, evaluates the liveness result, and compares its temporary reference face with the enrolled selfie. A match is **only a match to that selfie**; it is not government-ID verification, bank KYC, or proof of legal identity. The app remains a local academic demo and only records simulated transfers.

1. Deploy `aws/face-liveness-stack.yaml` to the AWS account and region used for Rekognition. It creates a Cognito Identity Pool with a guest role limited to `rekognition:StartFaceLivenessSession` and a managed policy for the backend. For example, from the project root run `aws cloudformation deploy --template-file aws/face-liveness-stack.yaml --stack-name privagentai-biometric-demo --capabilities CAPABILITY_NAMED_IAM --region ap-south-1`, then get outputs with `aws cloudformation describe-stacks --stack-name privagentai-biometric-demo --query "Stacks[0].Outputs" --output table --region ap-south-1`. Review the template before deploying. Do not put AWS credentials in Vite environment variables or browser code.
2. Attach the stack's `BackendPolicyArn` output to the IAM user/role used by the backend. For a local demo, configure a named AWS CLI profile and set `$env:AWS_PROFILE="your-profile-name"` in the PowerShell window running the backend; for hosted deployment, use the runtime's IAM role. Never commit credentials.
3. In `frontend`, copy `.env.example` to `.env.local` and set `VITE_AWS_IDENTITY_POOL_ID` for that same region. The backend returns the liveness session's region to the client, avoiding a separate frontend region mismatch. Keep the identity pool guest role restricted to the one streaming action.
4. In `backend`, copy `.env.example` to `.env`. Set `AWS_REGION` to the matching region and generate an encryption key with:

   ```powershell
   python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
   ```

   Put the generated value in `BIOMETRIC_ENCRYPTION_KEY`. Keep this key backed up securely and separate from the SQLite database; changing it makes existing enrolled references unreadable. Do not commit `.env`.
5. Install the updated backend and frontend dependencies, then restart both development servers. After signing in, open **Security Center**, read the consent text, explicitly opt in, and enroll a clear selfie. High-risk transfers can then start the AWS-hosted liveness flow.

AWS liveness is probabilistic and thresholds require evaluation for the deployment population and risk. This demo defaults to confidence 90 and face similarity 95; tune these with a documented validation plan. Provide a non-biometric alternative in any real customer-facing service, obtain informed consent, set retention/deletion rules, and complete applicable privacy, security, accessibility, legal, and regulatory reviews before any production use. If AWS is not configured, enrollment and step-up are disabled and the app does not claim a check passed.

## API endpoints

`POST /login`, `GET /me`, `GET /my-account`, `GET /banks`, `GET /banks/{bank_id}/policies`, `POST /compare-policies`, `POST /ask`, `POST /transfer`, `GET /transactions`, `GET /security-status`, `POST /biometric/enrollment`, `DELETE /biometric/enrollment`, `POST /biometric/session`, and `POST /biometric/session/{session_id}/complete`. Use `/docs` to inspect request schemas.

## Limitations

This is not a real banking service. Do not use it for real banking decisions, financial advice, legal identity verification, or payments. A configured AWS flow checks liveness and compares to a user's enrolled selfie; it is not KYC and does not guarantee a genuine identity. Production use would require substantial security, privacy, consent, alternative-access, regulatory, threshold-validation, and threat-model work.

