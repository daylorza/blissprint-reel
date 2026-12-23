import AVFoundation
import Vision

let source = AVURLAsset(url: URL(fileURLWithPath: CommandLine.arguments[1]))
let track = try await source.loadTracks(withMediaType: .video)[0]
let reader = try AVAssetReader(asset: source)
let output = AVAssetReaderTrackOutput(track: track, outputSettings: [
    kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_32BGRA
])
reader.add(output)
reader.startReading()
let segment = VNGeneratePersonSegmentationRequest()
segment.qualityLevel = .accurate
segment.outputPixelFormat = kCVPixelFormatType_OneComponent8
let sequence = VNSequenceRequestHandler()
var count = 0
while let sample = output.copyNextSampleBuffer(), let image = sample.imageBuffer {
    try autoreleasepool {
        try sequence.perform([segment], on: image)
        let mask = segment.results![0].pixelBuffer
        CVPixelBufferLockBaseAddress(mask, .readOnly)
        defer { CVPixelBufferUnlockBaseAddress(mask, .readOnly) }
        let width = CVPixelBufferGetWidth(mask), height = CVPixelBufferGetHeight(mask)
        let header = "P5\n\(width) \(height)\n255\n"
        var frame = Data(header.utf8)
        let base = CVPixelBufferGetBaseAddress(mask)!
        for row in 0..<height {
            let line = base.advanced(by: row * CVPixelBufferGetBytesPerRow(mask))
            frame.append(line.assumingMemoryBound(to: UInt8.self), count: width)
        }
        FileHandle.standardOutput.write(frame)
        count += 1
    }
}
precondition(reader.status == .completed && count > 0)
