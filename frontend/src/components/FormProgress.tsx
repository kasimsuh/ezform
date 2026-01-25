type FormProgressProps = {
  progress: FormProgress;
};

type FormProgress = {
  completed: number;
  total: number;
};

export default function FormProgress({ progress }: FormProgressProps) {
  return (
    <div className="form-progress">
      <h3>Form Progress</h3>
      <div className="progress-bar">
        <div
          className="progress-fill"
          style={{
            width:
              progress.total > 0
                ? `${(progress.completed / progress.total) * 100}%`
                : "0%",
          }}
        />
      </div>
      <p>
        {progress.completed} of {progress.total} fields filled
      </p>
    </div>
  );
}
