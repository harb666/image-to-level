-- Scene Utopia / Boba Tea Rush: asset ids you upload yourself (Creator Hub -> Development Items).
-- Every entry is deliberately EMPTY: no asset id is invented here. Empty = the game falls back to Roblox's built-in
-- look (default particle sprite, no music, no sound effects) and still works.
-- Paste ids as "rbxassetid://1234567890".

local Assets = {
	Music = "", -- looping lounge / hyperpop track for the mansion (Sound.SoundId)
	MusicVolume = 0.35,
	ServeSound = "", -- a happy chime when a drink is served
	PerfectSound = "", -- sparkle for a perfect drink
	WalkoutSound = "", -- a sad "hmph" when a customer leaves
	LevelUpSound = "",
	MistTexture = "", -- soft white puff for the waterfall mist (ParticleEmitter.Texture)
	PetalTexture = "", -- a pink cherry-blossom petal for the falling petals
	SparkleTexture = "", -- a 4-point star for the perfect-serve burst
	BobaBatDecal = "", -- optional decal for the Boba Bat mascot's face
}

return Assets
