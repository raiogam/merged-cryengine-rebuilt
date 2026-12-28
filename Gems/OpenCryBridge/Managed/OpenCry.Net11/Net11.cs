// SPDX-License-Identifier: Apache-2.0 OR MIT
using System.Buffers;
using ZstdSharp;

namespace System.IO
{
    /// <summary>A seekable stream over memory that is never written to.</summary>
    public sealed class ReadOnlyMemoryStream(ReadOnlyMemory<byte> memory) : Stream
    {
        private int _position;

        public override bool CanRead => true;
        public override bool CanSeek => true;
        public override bool CanWrite => false;
        public override long Length => memory.Length;

        public override long Position
        {
            get => _position;
            set
            {
                ArgumentOutOfRangeException.ThrowIfNegative(value);
                ArgumentOutOfRangeException.ThrowIfGreaterThan(value, int.MaxValue);
                _position = (int)value;
            }
        }

        public override int Read(Span<byte> buffer)
        {
            var count = Math.Min(buffer.Length, Math.Max(0, memory.Length - _position));
            if (count == 0) return 0;
            memory.Span.Slice(_position, count).CopyTo(buffer);
            _position += count;
            return count;
        }

        public override int Read(byte[] buffer, int offset, int count) => Read(buffer.AsSpan(offset, count));

        public override long Seek(long offset, SeekOrigin origin)
        {
            var target = offset + origin switch
            {
                SeekOrigin.Begin => 0,
                SeekOrigin.Current => _position,
                SeekOrigin.End => memory.Length,
                _ => throw new ArgumentException("Unknown origin.", nameof(origin)),
            };
            if (target < 0) throw new IOException("Cannot seek before the start.");
            return Position = target;
        }

        public override void Flush() { }
        public override void SetLength(long value) => throw new NotSupportedException();
        public override void Write(byte[] buffer, int offset, int count) => throw new NotSupportedException();
    }
}

namespace System.IO.Compression
{
    /// <summary>Collects a zlib stream that arrives in pieces and inflates it once.</summary>
    public sealed class DeferredZLibDecoder : IDisposable
    {
        private readonly MemoryStream _input = new();

        public void Append(ReadOnlySpan<byte> data) => _input.Write(data);

        /// <summary>DestinationTooSmall means the stream filled the destination and may hold more.</summary>
        public OperationStatus Finish(Span<byte> destination, out int written)
        {
            written = 0;
            if (_input.Length == 0) return OperationStatus.NeedMoreData;
            _input.Position = 0;
            try
            {
                using var stream = new ZLibStream(_input, CompressionMode.Decompress, leaveOpen: true);
                while (written < destination.Length)
                {
                    var count = stream.Read(destination[written..]);
                    if (count == 0) return OperationStatus.Done;
                    written += count;
                }
                return OperationStatus.DestinationTooSmall;
            }
            catch (InvalidDataException) { return OperationStatus.InvalidData; }
        }

        public void Dispose() => _input.Dispose();
    }

    public sealed class ZstandardDictionary
    {
        internal byte[] Data { get; }
        private ZstandardDictionary(byte[] data) => Data = data;
        public static ZstandardDictionary Create(ReadOnlySpan<byte> buffer) => new(buffer.ToArray());
    }

    public static class ZstandardDecoder
    {
        public static bool TryDecompress(ReadOnlySpan<byte> source, Span<byte> destination, out int bytesWritten) =>
            TryDecompress(source, destination, out bytesWritten, null);

        /// <summary>False when the data is corrupt, truncated or does not fit.</summary>
        public static bool TryDecompress(
            ReadOnlySpan<byte> source, Span<byte> destination, out int bytesWritten, ZstandardDictionary? dictionary)
        {
            bytesWritten = 0;
            using var decoder = new Decompressor();
            if (dictionary is not null) decoder.LoadDictionary(dictionary.Data);
            try { return decoder.TryUnwrap(source, destination, out bytesWritten); }
            catch (ZstdException) { return false; }
        }
    }
}
