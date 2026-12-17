# Shoppy — Comsync Forward Deployed Engineering Intern Submission

**Option selected:** Option 1 — Build a voice agent

## Who it is for and why I picked this use case

I built Shoppy for small retail and grocery shopkeepers who need a simple way to manage everyday sales and inventory. These tasks involve frequent updates, and voice can be more convenient than navigating forms or typing—especially when shopkeepers naturally communicate in Hindi, English, or Hinglish. I wanted to explore how a voice agent could turn ordinary spoken instructions into useful, verifiable shop operations.

## What broke and what I did about it

A recurring challenge was speech-recognition errors in mixed-language commands. For example, the browser sometimes transcribed “sell” as “cell”. I updated the intent-extraction prompt to use context when interpreting likely transcription errors, while avoiding unsafe assumptions.

I also encountered cases where the language model and deterministic rules identified different products. Rather than guessing, Shoppy asks the user to clarify. I added atomic stock validation so a sale cannot proceed when there is insufficient inventory, and request idempotency to prevent a retried chat request from recording the same sale twice.

One limitation I observed is that adding fractional quantities—such as half a kilogram—is not yet supported reliably through the current voice workflow.

## What other people said when they tried it

Three friends tried Shoppy and shared the following suggestions:

- **Aloukik:** Add authentication and role-based logins.
- **Soumya:** Allow shopkeepers to edit inventory directly.
- **Ayan:** Explore making Shoppy a remotely accessible agent, so a shopkeeper can manage shop operations by speaking to it from elsewhere.

My own testing also surfaced the need for more reliable fractional-quantity support, such as adding half a kilogram.

These are suggestions for future improvements, not features currently implemented. The feedback pointed to opportunities around access control, inventory flexibility, and remote operation.

## What I would build next with one more week

I would first improve fractional-quantity handling and add a safe inventory-editing workflow. Next, I would explore authentication and role-based access, followed by remote voice-based shop management. I would also improve Hindi and Hinglish command coverage and test the product with shopkeepers in real store workflows.

## Tools and AI systems used

- **Backend:** Python, FastAPI, SQLite, Pydantic
- **Frontend and voice:** HTML, CSS, JavaScript, browser Web Speech API
- **Language model:** NVIDIA Nemotron 3 Ultra through NVIDIA's hosted API
- **Development:** ChatGPT and AI-assisted coding tools for implementation, debugging, and test development

## Project links

- **Source code:** https://github.com/ShreyanshShakya/comsync
- **Live application:** Add the deployed Render URL in the submission form.
