// One local Foundation Models API request per process. No game or policy state.
import Foundation
import FoundationModels

struct Request: Decodable {
    let model: String
    let instructions: String
    let prompt: String
    let choices: [String]
    let min_ticks: Int
    let max_ticks: Int
    let temperature: Double
    let max_output_tokens: Int
}

struct Usage: Encodable {
    let input_tokens: Int?
    let output_tokens: Int?
    let total_tokens: Int?
}

struct Reply: Encodable {
    var output: String?
    var usage: Usage?
    var error: String?
}

func generate(_ request: Request) async throws -> Reply {
    let model: SystemLanguageModel
    switch request.model {
    case "SystemLanguageModel.default": model = .default
    default: return Reply(error: "unsupported_model")
    }
    guard model.availability == .available else { return Reply(error: "model_unavailable") }
    guard !request.choices.isEmpty, request.min_ticks > 0, request.min_ticks <= request.max_ticks,
          request.max_output_tokens > 0 else { return Reply(error: "invalid_request") }

    let root = DynamicGenerationSchema(name: "Decision", properties: [
        .init(name: "choice", schema: .init(type: String.self, guides: [.anyOf(request.choices)])),
        .init(name: "n_ticks", schema: .init(type: Int.self, guides: [
            .range(request.min_ticks...request.max_ticks)
        ]))
    ])
    let schema = try GenerationSchema(root: root, dependencies: [])
    let session = LanguageModelSession(model: model, instructions: request.instructions)
    let options = GenerationOptions(temperature: request.temperature,
                                    maximumResponseTokens: request.max_output_tokens)
    let response = try await session.respond(to: request.prompt, schema: schema, options: options)
    // Count actual transcript entries including the framework's formatting. No estimates.
    let entries = Array(session.transcript)
    var usage = Usage(input_tokens: nil, output_tokens: nil, total_tokens: nil)
    if #available(macOS 26.4, *), case .response? = entries.last {
        let input = try? await model.tokenCount(for: entries.dropLast())
        let output = try? await model.tokenCount(for: entries.suffix(1))
        let total = try? await model.tokenCount(for: entries)
        usage = Usage(input_tokens: input, output_tokens: output, total_tokens: total)
    }
    return Reply(output: response.content.jsonString, usage: usage)
}

func errorCode(_ error: Error) -> String {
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
