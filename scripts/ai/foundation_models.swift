// One local Foundation Models request per process. No game or policy state.
import Foundation
import FoundationModels

struct Request: Decodable {
    let model: String
    let instructions: String
    let prompt: String
    let choice_count: Int?
    let planning: Bool?
    let pool_facts: Bool?
    let single_fact: Bool?
    let min_ticks: Int
    let max_ticks: Int
    let temperature: Double
    let max_output_tokens: Int
    // Reconstruct the previous schema for measurement only. Never generate legacy requests.
    let measure_only: Bool?
    let choices: [String]?
}

struct Usage: Encodable {
    let input_tokens: Int?
    let output_tokens: Int?
    let total_tokens: Int?
}

struct Budget: Encodable {
    let capacity: Int
    let output_reserve: Int
    let margin = 128
    var method = "unavailable"
    var components = [String: Int]()
    var estimated_input: Int?
    var required: Int? { estimated_input.map { $0 + output_reserve + margin } }
    var admitted: Bool { required.map { $0 <= capacity } ?? false }
    // Computed properties need explicit encoding, so derive required/admitted in the reader.
}

struct Reply: Encodable {
    var output: String?
    var usage: Usage?
    var budget: Budget?
    var error: String?
}

func decisionSchema(_ request: Request) throws -> GenerationSchema {
    // Snapshot probes run in their own sessions and cannot produce game actions.
    if request.single_fact == true {
        return try GenerationSchema(root: .init(name: "Answer", properties: [
            .init(name: "answer", schema: .init(type: Int.self))
        ]), dependencies: [])
    }
    if request.pool_facts == true {
        let fields: [DynamicGenerationSchema.Property] = [
            .init(name: "row", schema: .init(type: Int.self)),
            .init(name: "passed", schema: .init(type: Bool.self)),
            .init(name: "shooters", schema: .init(type: Int.self)),
            .init(name: "role", schema: .init(type: String.self, guides: [
                .anyOf(["shooter", "income", "blast", "block", "base"])
            ])),
            .init(name: "layers", schema: .init(type: String.self, guides: [
                .anyOf(["bare", "pad", "stack"])
            ])),
            .init(name: "balance", schema: .init(type: Int.self)),
            .init(name: "pending", schema: .init(type: Int.self)),
            .init(name: "cooldown", schema: .init(type: Int.self)),
            .init(name: "legal", schema: .init(type: Bool.self))
        ]
        return try GenerationSchema(root: .init(name: "PoolFacts", properties: fields), dependencies: [])
    }
    let choice: DynamicGenerationSchema
    if let labels = request.choices, request.measure_only == true {
        choice = .init(type: String.self, guides: [.anyOf(labels)])
    } else {
        guard let count = request.choice_count, count > 0 else { throw InvalidRequest() }
        choice = .init(type: Int.self, guides: [.range(0...(count - 1))])
    }
    var fields: [DynamicGenerationSchema.Property] = [
        .init(name: "choice", schema: choice),
        .init(name: "n_ticks", schema: .init(type: Int.self, guides: [
            .range(request.min_ticks...request.max_ticks)
        ]))
    ]
    if request.planning == true {
        fields.append(.init(name: "plan", schema: .init(type: String.self)))
    }
    return try GenerationSchema(root: .init(name: "Decision", properties: fields), dependencies: [])
}

struct InvalidRequest: Error {}

func preflight(_ request: Request, model: SystemLanguageModel, session: LanguageModelSession,
               schema: GenerationSchema, options: GenerationOptions) async -> Budget {
    var result = Budget(capacity: model.contextSize, output_reserve: request.max_output_tokens)
    guard #available(macOS 26.4, *) else { return result }
    // Count a prospective transcript including the same response format used by respond().
    let entry = Transcript.Prompt(segments: [.text(.init(content: request.prompt))],
                                  options: options, responseFormat: .init(schema: schema))
    let entries = Array(session.transcript) + [Transcript.Entry.prompt(entry)]
    result.estimated_input = try? await model.tokenCount(for: entries)
    result.components["instructions"] = try? await model.tokenCount(for: Instructions(request.instructions))
    result.components["schema"] = try? await model.tokenCount(for: schema)
    result.components["prompt"] = try? await model.tokenCount(for: request.prompt)
    for line in request.prompt.split(separator: "\n") {
        for name in ["state", "legal_actions", "plan", "facts", "question"] where line.hasPrefix("\"\(name)\":") {
            result.components[name] = try? await model.tokenCount(for: String(line))
        }
    }
    if result.estimated_input != nil {
        result.method = "sdk_prospective_transcript"
    } else if let instructions = result.components["instructions"], let schema = result.components["schema"],
              let prompt = result.components["prompt"] {
        result.method = "sdk_component_sum"
        result.estimated_input = instructions + schema + prompt
    }
    return result
}

func generate(_ request: Request) async throws -> Reply {
    let model: SystemLanguageModel
    switch request.model {
    case "SystemLanguageModel.default": model = .default
    default: return Reply(error: "unsupported_model")
    }
    guard model.availability == .available else { return Reply(error: "model_unavailable") }
    guard request.min_ticks > 0, request.min_ticks <= request.max_ticks,
          request.max_output_tokens > 0 else { return Reply(error: "invalid_request") }

    let schema = try decisionSchema(request)
    let session = LanguageModelSession(model: model, instructions: request.instructions)
    let options = GenerationOptions(temperature: request.temperature,
                                    maximumResponseTokens: request.max_output_tokens)
    let budget = await preflight(request, model: model, session: session, schema: schema, options: options)
    if request.measure_only == true { return Reply(budget: budget) }
    guard budget.admitted else {
        return Reply(budget: budget, error: budget.required == nil ? "context_unavailable" : "context_budget")
    }
    do {
        let response = try await session.respond(to: request.prompt, schema: schema, options: options)
        let entries = Array(session.transcript)
        var usage = Usage(input_tokens: nil, output_tokens: nil, total_tokens: nil)
        if #available(macOS 26.4, *), case .response? = entries.last {
            let input = try? await model.tokenCount(for: entries.dropLast())
            let output = try? await model.tokenCount(for: entries.suffix(1))
            let total = try? await model.tokenCount(for: entries)
            usage = Usage(input_tokens: input, output_tokens: output, total_tokens: total)
        }
        return Reply(output: response.content.jsonString, usage: usage, budget: budget)
    } catch {
        return Reply(budget: budget, error: errorCode(error))
    }
}

func errorCode(_ error: Error) -> String {
    if error is InvalidRequest { return "invalid_request" }
    guard let generation = error as? LanguageModelSession.GenerationError else { return "api_error" }
    switch generation {
    case .exceededContextWindowSize: return "context_limit"
    case .rateLimited: return "rate_limited"
    case .assetsUnavailable: return "model_unavailable"
    case .guardrailViolation, .refusal: return "refusal"
    case .decodingFailure: return "decoding_failure"
    case .unsupportedGuide: return "unsupported_guide"
    case .unsupportedLanguageOrLocale: return "unsupported_locale"
    default: return "api_error"
    }
}

let reply: Reply
do {
    let data = FileHandle.standardInput.readDataToEndOfFile()
    reply = try await generate(JSONDecoder().decode(Request.self, from: data))
} catch {
    reply = Reply(error: errorCode(error))
}
FileHandle.standardOutput.write(try JSONEncoder().encode(reply))
