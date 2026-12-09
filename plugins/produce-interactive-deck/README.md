# Interactive Deck Studio

Plan a multi-scene HTML presentation for a specific audience, then rehearse its actual playback. The Chinese-language skill covers storyboarding, action and feedback, and state carried between scenes. Its visual review compares a viewer’s unaided reading of the screen with the intended story.

## First run

In a checkout that contains this contribution, use Codex to add the local marketplace and install the plugin. A local path lets a reviewer try the proposed package before it is added to the upstream catalog.

```sh
codex plugin marketplace add .
codex plugin add produce-interactive-deck@community-plugins
```

Start a new Codex task. The following prompt uses fictional material and asks for a plan in chat.

> Use $produce-interactive-deck:produce-interactive-deck. In a three-scene desktop presentation, a museum visitor chooses a viewing angle, opens an optional label, and later sees the result of their choice. Write the storyboard in chat. Identify the first visible action, the return point from the label, and the evidence needed after rehearsal. Stop after the plan.

An effective plan lets the visitor finish without reading the label. Closing the label restores the earlier choice, and a later frame makes that choice identifiable. To apply the plan to a real deck, provide the brief, project entry point, audience and approved output location. A browser is needed for playback; visual readback needs a host with image input.

## Access and failure behavior

The package contains instructions and reference text. It has no service, hooks, runtime dependencies or credentials. Codex supplies its configured model, workspace permissions, file tools and any available browser or image tools. For production, it may read the supplied brief and assets and write HTML, local assets, progress notes or rehearsal captures in the authorized workspace. The plugin declares Read and Write. The catalog’s ON_USE policy adds no plugin login.

The plugin specifies no external endpoint. Prompts, attachments and screenshots used with a hosted model follow the host’s configured provider and data policy. Limit a review to material approved for that provider. Local rehearsal does not require an external hosting service. Publication is a separate action at a user-approved destination.

To rehearse a failure, give only a description of a deck and ask for evidence that a branch returns correctly. The skill should identify the missing playable entry point and leave that check pending. When screenshots or image input are unavailable, it should record the visual check as unverified. An inspectable source file alone cannot demonstrate what the audience saw.

## Source and verification

The four skill files match [the MIT-licensed v0.1.0 release](https://github.com/Ethereal-Space-one/produce-interactive-deck/releases/tag/v0.1.0). The public reference includes the author's analysis of an external HTML presentation; the presentation, its fonts, artwork and third-party engine are not distributed here. The reviewer suite needs Node.js 22.19 or later.

```sh
npm run validate:marketplace
npm run test:produce-interactive-deck
```

The companion checks exercise bundle integrity and offline reference discovery. Presenter pacing, visual quality and audience understanding require a playback rehearsal.
